/*
 * Copyright 2015-2021, James Steven Perry. All rights reserved.
 */

package com.jstevenperry.sportsnet.nba.service.plugins;

import com.jstevenperry.sportsnet.framework.model.NetworkRunnerPluginOutputType;
import com.jstevenperry.sportsnet.framework.persistence.SeasonDataDao;
import com.jstevenperry.sportsnet.nba.model.NbaSeasonData;
import org.springframework.beans.factory.annotation.Qualifier;

public class NbaPlayoffPlugin2022 extends NbaTournamentRunnerPlugin {

    public NbaPlayoffPlugin2022(@Qualifier("nbaSeasonDataDao") final SeasonDataDao<NbaSeasonData> seasonDataDao) {
        super(seasonDataDao);
    }

    @Override
    public Integer getTournamentYear() {
        return 2022;
    }

    @Override
    public String getTournamentYearForDisplay() {
        return "2022-23";
    }

    @Override
    public NetworkRunnerPluginOutputType getOutputType() {
        return NetworkRunnerPluginOutputType.TEAM_RANKING;
    }

}
